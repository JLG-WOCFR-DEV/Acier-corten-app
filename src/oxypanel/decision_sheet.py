"""Unified 5-question project decision sheet (Roadmap P0/P1).

Preserves the six technical verdict criteria (`verdict.py`) and groups them with
complementary evidence into five decision questions:
  1. drawing_fidelity    — Le dessin est-il fidèle ?
  2. usage_fit           — Remplit-il son usage ?
  3. cutting_readiness   — Que reste-t-il à régler pour la découpe ?
  4. installed_behavior  — Comment se comporte-t-il en pose ?
  5. supplier_acceptance — Qu'a accepté Oxymax ?

No average score is ever computed: the worst status always surfaces, and missing
proofs stay explicitly named so a block or provisional rule can never be masked.
"""

from pathlib import Path

from . import site_conditions
from . import verdict as panel_verdict
from .mechanical_case import read_json

QUESTION_IDS = (
    "drawing_fidelity",
    "usage_fit",
    "cutting_readiness",
    "installed_behavior",
    "supplier_acceptance",
)
STATUSES = ("ready", "review", "missing", "blocked")
STATUS_LABELS = {
    "ready": "Preuve réunie",
    "review": "À revoir / confirmer",
    "missing": "Preuve manquante",
    "blocked": "Bloqué",
}
WORKSHOP_CRITERIA = ("cutting", "flatness", "format", "thickness", "handling")


def _worst(statuses):
    return max(statuses, key=STATUSES.index)


def _read_brief(root):
    if root is None:
        return None
    brief_path = Path(root) / "cutting-brief.json"
    if not brief_path.is_file():
        return None
    try:
        data = read_json(brief_path)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _drawing_fidelity(snapshot, brief):
    project = snapshot["project"]
    panels = snapshot.get("panels") or []
    dirty = bool(project.get("dirty"))
    source_import = snapshot.get("source_import")
    cutting_review = snapshot.get("cutting_review") or {}
    protected = ((brief or {}).get("spec") or {}).get("protected_zones") or []

    evidence = []
    if project.get("active_revision"):
        evidence.append(f"Révision active : {project['active_revision']}")
    if protected:
        evidence.append(f"{len(protected)} zone(s) protégée(s) déclarée(s) dans le brief")
    if source_import:
        evidence.append(
            "Import source à jour" if source_import.get("state") == "current" else "Import source périmé"
        )
    if cutting_review.get("status"):
        evidence.append(f"Revue découpe auteur : {_review_status(cutting_review['status'])}")

    if not panels or not project.get("active_revision"):
        return {
            "id": "drawing_fidelity",
            "question": "Le dessin est-il fidèle ?",
            "status": "missing",
            "status_label": STATUS_LABELS["missing"],
            "summary": "Aucune analyse active : impossible de comparer le tracé au dessin d'origine.",
            "missing_proof": "À revoir par l'auteur après analyse géométrique.",
            "evidence": evidence,
            "next_action": "analyze",
        }
    if dirty or (source_import and source_import.get("state") == "stale"):
        return {
            "id": "drawing_fidelity",
            "question": "Le dessin est-il fidèle ?",
            "status": "review",
            "status_label": STATUS_LABELS["review"],
            "summary": "Le projet ou son cadrage a changé depuis la dernière révision analysée.",
            "missing_proof": "À revoir par l'auteur après réanalyse du tracé courant.",
            "evidence": evidence,
            "next_action": "analyze",
        }
    if cutting_review.get("status") == "accepted":
        return {
            "id": "drawing_fidelity",
            "question": "Le dessin est-il fidèle ?",
            "status": "ready",
            "status_label": STATUS_LABELS["ready"],
            "summary": "Tracé analysé à jour et examiné par l'auteur dans la revue découpe.",
            "missing_proof": None,
            "evidence": evidence,
            "next_action": None,
        }
    return {
        "id": "drawing_fidelity",
        "question": "Le dessin est-il fidèle ?",
        "status": "review",
        "status_label": STATUS_LABELS["review"],
        "summary": "Tracé analysé à jour, en attente de validation visuelle par l'auteur.",
        "missing_proof": "À revoir par l'auteur (comparaison au tracé d'origine et zones protégées).",
        "evidence": evidence,
        "next_action": "cutting",
    }


def _decimal(value, places=1):
    return f"{value:.{places}f}".replace(".", ",")


def _number(value):
    return f"{value:g}".replace(".", ",")


NUMERICAL_STATUS_LABELS = {
    "satisfactory": "critères enregistrés satisfaits",
    "not_converged": "non convergée",
    "insufficient": "insuffisante",
    "not_evaluated": "non évaluée",
    "force_balance_checked": "équilibre vérifié",
    "per_variant": "par variante",
    "reduced_model_only": "modèle réduit uniquement",
}


def _numerical_status(status):
    return NUMERICAL_STATUS_LABELS.get(status, status)


VERDICT_TEXTS = {"met": "besoin tenu", "review": "à revoir, écart inférieur à la tolérance", "missed": "besoin non tenu"}


def _situation_line(row):
    """« Voisin debout : 16,0 % de la cible visible, au plus 15 % ± 1 pt demandés, besoin non tenu »."""
    line = f"{row['name']} : {_decimal(100 * row['visible_fraction'])} % de la cible visible"
    if row["breakdown"]["through_gap"] > 0:
        line += f" (dont {_decimal(100 * row['breakdown']['through_gap'])} % par les joints)"
    limit = row["limit"]
    if limit is None:
        return f"{line}, objectif non défini"
    sense = "au plus" if limit["sense"] == "at_most" else "au moins"
    asked = f"{limit['visible_percent']:g}".replace(".", ",")
    doubt = f" ± {limit['tolerance_points']:g}".replace(".", ",") if limit["tolerance_points"] else ""
    return f"{line}, {sense} {asked}{doubt} % demandés, {VERDICT_TEXTS[row['verdict']]}"


def _privacy_advice(missed):
    """What to change first, from where the target is seen most in the situation furthest beyond its limit."""
    row = min(missed, key=lambda item: item["margin_points"])
    if row["limit"]["sense"] == "at_least":
        return f"Ouvrir davantage le motif devant la cible (« {row['name']} »)"
    advice = {
        "through_cutout": "Densifier le motif devant la cible",
        "through_gap": "Fermer les joints par un poteau aussi large qu’eux",
        "around_frame": "La cible se voit surtout à côté du panneau : l’élargir, le rehausser ou revoir l’implantation",
    }
    way = max(advice, key=lambda key: row["breakdown"][key])
    return f"{advice[way]} (« {row['name']} »)"


def _usage_fit(snapshot, privacy_measurement=None, brief=None):
    panels = snapshot.get("panels") or []
    dirty = bool(snapshot["project"].get("dirty"))
    evidence = []

    arbitration = (brief or {}).get("arbitration") if isinstance(brief, dict) else None
    study_derogation = isinstance(arbitration, dict) and arbitration.get("choice") == "explore_study"
    if isinstance(arbitration, dict):
        rule_ref = arbitration.get("rule_reference") or {}
        before_t = (arbitration.get("before") or {}).get("target_percent")
        after_t = (arbitration.get("after") or {}).get("target_percent")
        tol = (arbitration.get("after") or {}).get("tolerance_points")
        status_label = "confirmé" if rule_ref.get("status") == "confirmed" else "provisoire"
        if study_derogation:
            evidence.append(
                f"Arbitrage brief (Étude · dérogation recherchée) par {arbitration.get('author')} "
                f"le {arbitration.get('decided_utc')} : {_number(after_t)} % ± {_number(tol)} pts face au repère "
                f"{_number(rule_ref.get('max_open_percent'))} % ({status_label}) — {arbitration.get('reason')}"
            )
        elif arbitration.get("choice") == "adjust_target":
            evidence.append(
                f"Arbitrage brief (cible ajustée) par {arbitration.get('author')} "
                f"le {arbitration.get('decided_utc')} : {_number(before_t)} % → {_number(after_t)} % ± {_number(tol)} pts "
                f"(règle {_number(rule_ref.get('max_open_percent'))} %, {status_label}) — {arbitration.get('reason')}"
            )

    if not panels or dirty:
        return {
            "id": "usage_fit",
            "question": "Remplit-il son usage ?",
            "status": "missing",
            "status_label": STATUS_LABELS["missing"],
            "summary": "Usage non évalué sur la version courante du panneau.",
            "missing_proof": "Usage non évalué : analyser le panneau puis mesurer le vis-à-vis dans les vues choisies.",
            "evidence": evidence,
            "next_action": "analyze",
        }

    open_percents = [
        p["metrics"]["open_area_percent"]
        for p in panels
        if isinstance(p.get("metrics"), dict) and p["metrics"].get("open_area_percent") is not None
    ]
    if open_percents:
        evidence.append(f"Ajour global mesuré : {_decimal(max(open_percents))} %")

    has_bands = any(
        bool((p.get("metrics") or {}).get("occlusion", {}).get("height_bands"))
        for p in panels
    )
    has_occlusion = any(bool((p.get("metrics") or {}).get("occlusion")) for p in panels)
    brief_conflicts = [
        f
        for p in panels
        for f in (p.get("findings") or [])
        if f.get("code") == "BRIEF_SETTINGS_CHANGED"
    ]
    if brief_conflicts:
        evidence.append(f"{len(brief_conflicts)} écart(s) entre le brief et les réglages actifs")
    if has_bands:
        evidence.append("Carte d'occultation par bande de hauteur calculée (0° et 45°)")
    elif has_occlusion:
        evidence.append("Occultation angulaire globale calculée (sans bandes de hauteur)")

    stale = None
    if privacy_measurement is not None and privacy_measurement.get("current") is False:
        # A measurement of another revision proves nothing about this one.
        stale = privacy_measurement.get("stale_reason") or "Mesure de vis-à-vis périmée."
        evidence.append(f"Mesure de vis-à-vis périmée : {stale}")
        privacy_measurement = None
    if privacy_measurement is not None:
        verdict = privacy_measurement["verdict"]
        rows = privacy_measurement["situations"]
        evidence.extend(_situation_line(row) for row in rows)
        if len(rows) > 1:
            evidence.append(f"Situation la moins favorable : {rows[privacy_measurement['least_favourable']]['name']}")
        missed = [row["name"] for row in rows if row["verdict"] == "missed"]
        doubtful = [row["name"] for row in rows if row["verdict"] == "review"]
        if missed:
            status = "blocked"
            summary = f"Besoin d’intimité non tenu : {', '.join(missed)}."
            missing = f"{_privacy_advice([row for row in rows if row['verdict'] == 'missed'])}, puis remesurer."
        elif verdict == "undefined":
            status = "review"
            summary = "Mesuré, objectif non défini : aucune limite de visibilité à laquelle comparer la mesure."
            missing = "Indiquer la part visible acceptée dans au moins une situation."
        elif doubtful:
            status = "review"
            summary = f"Mesure trop proche de la limite pour conclure : {', '.join(doubtful)}."
            missing = "Vérifier sur place, ou préciser la position des yeux et des poteaux pour réduire la tolérance."
        else:
            status, missing = "ready", None
            summary = "Besoin d’intimité tenu dans chaque situation limitée, sur la révision active."
        action = None if status == "ready" else "preview"
        if status in ("ready", "review") and (brief_conflicts or study_derogation):
            status, action = "review", "cutting"
            if brief_conflicts:
                summary = f"{summary} Un écart de brief reste à arbitrer."
                missing = "Arbitrer l'écart entre le brief et les réglages actifs."
            else:
                summary = f"Étude : dérogation d’ajour demandée dans le brief. {summary}"
                missing = "Dérogation d’ajour en mode Étude : confirmer l’écart avec l’atelier."
        return {
            "id": "usage_fit",
            "question": "Remplit-il son usage ?",
            "status": status,
            "status_label": STATUS_LABELS[status],
            "summary": summary,
            "missing_proof": missing,
            "evidence": evidence,
            "next_action": action,
        }

    if stale is not None:
        return {
            "id": "usage_fit",
            "question": "Remplit-il son usage ?",
            "status": "review",
            "status_label": STATUS_LABELS["review"],
            "summary": "La dernière mesure de vis-à-vis concerne un autre état du dessin.",
            "missing_proof": stale,
            "evidence": evidence,
            "next_action": "preview",
        }

    if not has_occlusion:
        return {
            "id": "usage_fit",
            "question": "Remplit-il son usage ?",
            "status": "missing",
            "status_label": STATUS_LABELS["missing"],
            "summary": "Aucune mesure d'occultation ou de vis-à-vis enregistrée.",
            "missing_proof": "Usage non évalué : relancer l'analyse pour obtenir les bandes d'occultation et simuler le vis-à-vis.",
            "evidence": evidence,
            "next_action": "analyze",
        }

    return {
        "id": "usage_fit",
        "question": "Remplit-il son usage ?",
        "status": "review",
        "status_label": STATUS_LABELS["review"],
        "summary": "Occultation du panneau mesurée ; les lignes de vue observateur/cible restent à vérifier pour le site.",
        "missing_proof": "Lancer la simulation vis-à-vis (points d'observation et cible) pour conclure sur l'usage.",
        "evidence": evidence,
        "next_action": "preview",
    }


def _cutting_readiness(snapshot, combined_verdict):
    panels = snapshot.get("panels") or []
    dirty = bool(snapshot["project"].get("dirty"))
    evidence = []

    if not panels or dirty or combined_verdict is None:
        return {
            "id": "cutting_readiness",
            "question": "Que reste-t-il à régler pour la découpe ?",
            "status": "missing",
            "status_label": STATUS_LABELS["missing"],
            "summary": "Analyse géométrique absente ou périmée.",
            "missing_proof": "Règles à confirmer ou analyse à relancer sur la version courante.",
            "evidence": evidence,
            "next_action": "analyze",
        }

    workshop_lines = [line for line in combined_verdict["criteria"] if line["criterion"] in WORKSHOP_CRITERIA]
    blocked_lines = [line for line in workshop_lines if line["status"] == "blocked"]
    review_lines = [line for line in workshop_lines if line["status"] == "review"]
    unconfirmed_lines = [line for line in workshop_lines if line["source"] != "confirmed"]
    total_findings = sum(len(p.get("findings") or []) for p in panels)
    failed_dxf = [p["index"] for p in panels if p.get("dxf_roundtrip") and not p["dxf_roundtrip"].get("passed")]

    evidence.append(f"Verdict combiné : {combined_verdict['label']}")
    evidence.append(f"{total_findings} constat(s) sur {len(panels)} panneau(x)")
    if failed_dxf:
        evidence.append(f"Contrôle DXF relu en échec sur panneau(x) {', '.join(map(str, failed_dxf))}")
    elif any(p.get("dxf_roundtrip") for p in panels):
        evidence.append("DXF relu conforme à la tolérance")

    if blocked_lines or failed_dxf:
        names = ", ".join(line["label"] for line in blocked_lines)
        if failed_dxf:
            names = (names + ", " if names else "") + "DXF relu"
        return {
            "id": "cutting_readiness",
            "question": "Que reste-t-il à régler pour la découpe ?",
            "status": "blocked",
            "status_label": STATUS_LABELS["blocked"],
            "summary": f"Blocage détecté sur : {names}. Aucun score moyen ne masque ce blocage.",
            "missing_proof": "Corriger les défauts bloquants ou adapter le format/épaisseur.",
            "evidence": evidence,
            "next_action": "cutting",
        }
    if review_lines or unconfirmed_lines:
        reasons = []
        if review_lines:
            reasons.append("à faire valider : " + ", ".join(line["label"] for line in review_lines))
        if unconfirmed_lines:
            reasons.append("seuils non confirmés par l'atelier : " + ", ".join(line["label"] for line in unconfirmed_lines))
        return {
            "id": "cutting_readiness",
            "question": "Que reste-t-il à régler pour la découpe ?",
            "status": "review",
            "status_label": STATUS_LABELS["review"],
            "summary": "Aucun blocage géométrique, mais des points restent à lever (" + " ; ".join(reasons) + ").",
            "missing_proof": "Règles à confirmer dans le profil atelier ou défauts à corriger.",
            "evidence": evidence,
            "next_action": "cutting" if review_lines else "workshop",
        }
    return {
        "id": "cutting_readiness",
        "question": "Que reste-t-il à régler pour la découpe ?",
        "status": "ready",
        "status_label": STATUS_LABELS["ready"],
        "summary": "Critères de découpe, planéité, format, épaisseur et manutention conformes aux seuils confirmés.",
        "missing_proof": None,
        "evidence": evidence,
        "next_action": None,
    }


def _installed_behavior(snapshot, combined_verdict):
    project = snapshot["project"]
    runs = snapshot.get("runs") or []
    site = project.get("site")
    evidence = []

    stiffness_line = None
    if combined_verdict is not None:
        stiffness_line = next((line for line in combined_verdict["criteria"] if line["criterion"] == "stiffness"), None)
        if stiffness_line:
            evidence.append(f"Indicateur rigidité : {stiffness_line['status_label']} ({stiffness_line['source_text']})")

    if site:
        stiff_note = ""
        if site.get("horizontal_stiffeners"):
            hs = site["horizontal_stiffeners"]
            stiff_note = f" + {hs['count']} traverse(s) ({hs['profile']})"
        supports = site_conditions.SUPPORTS.get(site["supports"], site["supports"])
        evidence.append(f"Site déclaré : appuis {supports}{stiff_note}, vent {_number(site['wind_pressure_kN_m2'])} kN/m²")
    else:
        evidence.append("Site non déclaré : valeurs provisoires par défaut (0,6 kN/m², deux poteaux)")

    completed_runs = [r for r in runs if r.get("execution_status") == "completed" and r.get("results")]
    current_runs = [r for r in completed_runs if r.get("current")]

    if current_runs:
        latest = current_runs[0]
        res = latest["results"]
        num = res.get("numerical_status", "not_evaluated")
        ma = (res.get("model_assessment") or {}).get("status")
        evidence.append(
            f"Calcul EF courant ({latest['solver']}) : déplacement {_decimal(res['max_displacement_mm'], 2)} mm, "
            f"von Mises {_decimal(res['max_von_mises_MPa'], 1)} MPa, convergence : {_numerical_status(num)}"
        )
        if (stiffness_line and stiffness_line["status"] == "blocked") or ma == "beyond_elastic_model":
            return {
                "id": "installed_behavior",
                "question": "Comment se comporte-t-il en pose ?",
                "status": "blocked",
                "status_label": STATUS_LABELS["blocked"],
                "summary": "Limite élastique dépassée sous charge : le panneau risque une déformation permanente.",
                "missing_proof": "Épaissir la tôle, ajouter une traverse vérifiée ou réduire l'ajour, puis recalculer.",
                "evidence": evidence,
                "next_action": "mechanics",
            }
        if num == "satisfactory" and ma == "no_limit_detected" and site is not None:
            return {
                "id": "installed_behavior",
                "question": "Comment se comporte-t-il en pose ?",
                "status": "ready",
                "status_label": STATUS_LABELS["ready"],
                "summary": "Calcul éléments finis courant convergé sans dépassement élastique détecté (qualification expérimentale).",
                "missing_proof": None,
                "evidence": evidence,
                "next_action": None,
            }
        return {
            "id": "installed_behavior",
            "question": "Comment se comporte-t-il en pose ?",
            "status": "review",
            "status_label": STATUS_LABELS["review"],
            "summary": "Calcul éléments finis présent mais des vérifications restent ouvertes (site, convergence ou limites de validité).",
            "missing_proof": "Vérifier la convergence de maillage, les limites de validité par grandeur et les conditions de site.",
            "evidence": evidence,
            "next_action": "mechanics",
        }

    if stiffness_line and stiffness_line["status"] == "blocked":
        return {
            "id": "installed_behavior",
            "question": "Comment se comporte-t-il en pose ?",
            "status": "blocked",
            "status_label": STATUS_LABELS["blocked"],
            "summary": "L'indicateur rapide de rigidité dépasse la limite élastique sous le vent de calcul.",
            "missing_proof": "Renforcer le montage (traverse ou épaisseur) puis confirmer par calcul éléments finis.",
            "evidence": evidence,
            "next_action": "mechanics",
        }

    if completed_runs:
        evidence.append(f"{len(completed_runs)} calcul(s) EF périmé(s) sur une révision ou configuration antérieure")
        return {
            "id": "installed_behavior",
            "question": "Comment se comporte-t-il en pose ?",
            "status": "missing",
            "status_label": STATUS_LABELS["missing"],
            "summary": "Les calculs éléments finis existants sont périmés par rapport au projet courant.",
            "missing_proof": "Calcul périmé : relancer le calcul mécanique sur la révision active.",
            "evidence": evidence,
            "next_action": "mechanics",
        }

    return {
        "id": "installed_behavior",
        "question": "Comment se comporte-t-il en pose ?",
        "status": "missing",
        "status_label": STATUS_LABELS["missing"],
        "summary": "Aucun calcul éléments finis lancé ; seul l'indicateur poutre rapide est disponible.",
        "missing_proof": "Calcul absent : comparer les montages/épaisseurs puis lancer un calcul éléments finis adapté.",
        "evidence": evidence,
        "next_action": "mechanics",
    }


# Statuses of the cutting and dossier reviews, as the sheet shows them.
REVIEW_STATUS_LABELS = {
    "missing": "absente",
    "reviewing": "en cours",
    "accepted": "acceptée",
    "stale": "périmée",
    "blocked": "bloquée",
    "invalid": "invalide",
    "revoked": "révoquée",
    "awaiting_reviewer": "en attente du relecteur",
}


def _review_status(status):
    return REVIEW_STATUS_LABELS.get(status, status)


def workshop_named(name):
    """The workshop a dossier was sent to, and the same after « de ». Oxymax when nothing else is said."""
    name = " ".join((name or "").split())
    if not name or "oxymax" in name.casefold():
        name = "Oxymax"
    return name, ("d'" if name[0].casefold() in "aeiouhyàâéèêëîïôùûœ" else "de ") + name


def _supplier_reply(current, active_rev, evidence):
    """The latest dated reply that answers the transmission of the active revision, if any."""
    if not current:
        return None
    reply = current[-1]
    who, of_whom = workshop_named(reply.get("supplier"))
    labels = {"accepted": "acceptée", "accepted_with_reservations": "acceptée avec réserves", "refused": "refusée"}
    evidence.append(
        f"Réponse {of_whom} du {reply['response_date']}, réf. {reply['reference']} : "
        f"{labels[reply['decision']]} pour {reply['quantity']} pièce(s), révision {reply['revision']}"
    )
    if reply["rules_pending"]:
        evidence.append(
            f"{len(reply['rules_pending'])} règle(s) confirmée(s) à reporter au profil atelier "
            "(validation explicite requise)"
        )
    elif reply["rules_applied"]:
        evidence.append(f"{len(reply['rules_applied'])} règle(s) confirmée(s) reportée(s) au profil atelier")
    if reply["decision"] == "accepted":
        status, summary, missing, action = (
            "ready",
            f"{who} a accepté la révision {active_rev} ({reply['quantity']} pièce(s)).",
            None,
            "apply_rules" if reply["rules_pending"] else None,
        )
    elif reply["decision"] == "accepted_with_reservations":
        status, summary, missing, action = (
            "review",
            f"{who} accepte la révision {active_rev} avec réserves.",
            f"Lever les réserves : {reply['reservations']}",
            "lift_reservations",
        )
    else:
        status, summary, missing, action = (
            "blocked",
            f"{who} a refusé la révision {active_rev}.",
            f"Motif du refus : {reply['reservations']}",
            "cutting",
        )
    return {
        "id": "supplier_acceptance",
        "question": f"Qu'a accepté {who} ?",
        "status": status,
        "status_label": STATUS_LABELS[status],
        "summary": summary,
        "missing_proof": missing,
        "evidence": evidence,
        "next_action": action,
    }


def _supplier_acceptance(snapshot):
    project = snapshot["project"]
    active_rev = project.get("active_revision")
    dossier_review = snapshot.get("dossier_review") or {}
    delivery = snapshot.get("workshop_delivery") or {}
    entries = delivery.get("entries") or []
    evidence = []

    if dossier_review.get("status"):
        evidence.append(f"Revue dossier : {_review_status(dossier_review['status'])}")

    responses = (snapshot.get("supplier_responses") or {}).get("entries") or []
    answered = _supplier_reply([r for r in responses if r.get("current")], active_rev, evidence)
    if answered is not None:
        return answered
    older = sorted({r["revision"] for r in responses if not r.get("current")})
    if older:
        evidence.append(
            f"Réponse {workshop_named(responses[-1].get('supplier'))[1]} sur un dossier antérieur (révision {', '.join(older)}) : "
            "elle ne vaut pas pour le dossier actuel"
        )

    current_sent = [
        e for e in entries if e.get("current") and e.get("declaration") is not None
    ]
    stale_sent = [
        e for e in entries if not e.get("current") and e.get("declaration") is not None
    ]

    if current_sent:
        decl = current_sent[-1]["declaration"]
        who, of_whom = workshop_named(decl.get("recipient"))
        evidence.append(
            f"Dossier transmis pour la révision {active_rev} à {decl.get('recipient', 'atelier')} "
            f"({decl.get('declared_utc', 'date inconnue')})"
        )
        return {
            "id": "supplier_acceptance",
            "question": f"Qu'a accepté {who} ?",
            "status": "review",
            "status_label": STATUS_LABELS["review"],
            "summary": f"Demande transmise pour la révision active ; retour daté {of_whom} attendu (référence, quantité, révision).",
            "missing_proof": f"Enregistrer le retour daté {of_whom} pour confirmer les seuils et la faisabilité de cette révision.",
            "evidence": evidence,
            "next_action": "record_reply",
        }

    if stale_sent:
        evidence.append(f"{len(stale_sent)} transmission(s) sur une révision antérieure (non transférable)")
        return {
            "id": "supplier_acceptance",
            "question": "Qu'a accepté Oxymax ?",
            "status": "review",
            "status_label": STATUS_LABELS["review"],
            "summary": (
                "Une transmission existe sur un dossier antérieur : le dessin, le profil atelier "
                "ou les choix ont changé depuis, et aucun accord ne se transfère."
            ),
            "missing_proof": "Préparer et transmettre un nouveau dossier pour la révision active.",
            "evidence": evidence,
            "next_action": "transmit",
        }

    return {
        "id": "supplier_acceptance",
        "question": "Qu'a accepté Oxymax ?",
        "status": "missing",
        "status_label": STATUS_LABELS["missing"],
        "summary": "Aucun dossier transmis et aucun retour fournisseur enregistré pour cette révision.",
        "missing_proof": "Devis à demander ou réponse datée d'Oxymax attendue.",
        "evidence": evidence,
        "next_action": "transmit",
    }


def build_decision_sheet(snapshot, *, root=None, privacy_measurement=None):
    """Build the 5-question decision sheet for a project snapshot.

    Never averages criteria: `overall_status` is strictly the worst status
    among the five questions (`blocked` > `missing` > `review` > `ready`).
    """
    panels = snapshot.get("panels") or []
    panel_verdicts = [p["verdict"] for p in panels if isinstance(p.get("verdict"), dict)]
    combined = panel_verdict.combine(panel_verdicts) if panel_verdicts else None
    brief = _read_brief(root)

    questions = [
        _drawing_fidelity(snapshot, brief),
        _usage_fit(snapshot, privacy_measurement=privacy_measurement, brief=brief),
        _cutting_readiness(snapshot, combined),
        _installed_behavior(snapshot, combined),
        _supplier_acceptance(snapshot),
    ]
    overall = _worst([q["status"] for q in questions])
    counts = {s: sum(1 for q in questions if q["status"] == s) for s in STATUSES}

    return {
        "schema_version": 1,
        "purpose": "project_decision_sheet",
        "no_average_score": True,
        "revision_id": snapshot["project"].get("active_revision"),
        "dirty": bool(snapshot["project"].get("dirty")),
        "overall_status": overall,
        "overall_label": STATUS_LABELS[overall],
        "counts": counts,
        "technical_verdict": combined,
        "questions": questions,
    }
