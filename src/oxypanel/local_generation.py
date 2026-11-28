"""Bounded SVG design trial using a local llama.cpp-compatible server."""

from contextlib import contextmanager
import signal
from http.client import HTTPConnection, HTTPException
import json
import math
import os
from time import monotonic

from .cutting_workflow import check_svg, svg_text, validate_spec
from .model import InputError


class GenerationDeadline(BaseException):
    pass


@contextmanager
def _budget(seconds):
    # Each native request runs on the main thread of its own POSIX worker.
    def expired(signum, frame):
        raise GenerationDeadline()

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, seconds))
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _complete(messages, remaining, spec, target, mode):
    port = os.environ.get("OXYPANEL_AI_PORT", "8080")
    if not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise InputError("Port du serveur IA local invalide.")
    conn = HTTPConnection("127.0.0.1", int(port), timeout=remaining)
    try:
        fields = {
            "opening": {"type": "string", "enum": ["leaf", "bamboo", "wave", "diamond", "branch"]},
            "rows": {"type": "integer", "minimum": 1, "maximum": 8},
            "columns": {"type": "integer", "minimum": 1, "maximum": 8},
            "fill": {"type": "integer", "minimum": 30, "maximum": 100},
            "alternate": {"type": "boolean"},
        }
        schema = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
        instruction = (
            "Paramètre le dessin de claustra en JSON, en choisissant forme des ouvertures, nombre de rangées "
            "et de colonnes, taux de remplissage de chaque cellule (30 à 100) et alternance du sens. "
            "Le moteur trace des ouvertures fermées et maintient la bordure et les ponts. "
            "Le format JSON remplace les instructions de sortie SVG du brief."
        )
        body = {
            "response_format": {"type": "json_schema", "json_schema": {"name": "openings", "schema": schema}},
            "messages": [{"role": "system", "content": instruction}, *messages],
            "max_tokens": 160,
            "chat_template_kwargs": {"enable_thinking": False},
            "temperature": 0.6,
            "stream": False,
        }
        if mode == "svg":
            del body["response_format"]
            body["messages"][0] = {
                "role": "system",
                "content": "Dessine le motif demandé avec un SVG nominal en mm. Renvoie uniquement le SVG complet.",
            }
            body["max_tokens"] = 4096
        model = os.environ.get("OXYPANEL_AI_MODEL")
        if model:
            body["model"] = model
        conn.request("POST", "/v1/chat/completions", json.dumps(body), {"Content-Type": "application/json"})
        result = conn.getresponse()
        if result.status != 200:
            raise InputError(f"Le serveur IA local a répondu HTTP {result.status}.", code="ai_response")
        raw = result.read(100001)
        if len(raw) > 100000:
            raise InputError("Réponse IA locale trop volumineuse.", code="ai_response")
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or len(content.encode()) > 32000:
            raise InputError("Sortie du modèle au-delà de 32 Ko.", code="ai_response")
        if data["choices"][0].get("finish_reason") == "length":
            raise InputError("Le modèle a atteint le plafond de jetons.", code="ai_response")
        return (str(data.get("model") or model or "").strip() or "serveur local")[:120], content
    except InputError:
        raise
    except (KeyError, IndexError, TypeError, ValueError, RecursionError) as exc:
        raise InputError("Réponse du modèle malformée.", code="ai_response") from exc
    except (OSError, HTTPException) as exc:
        raise InputError(f"Serveur IA local indisponible ou réponse illisible (127.0.0.1, port {port}).") from exc
    finally:
        conn.close()


def _drawing(content, spec, target):
    """Construct closed nominal openings in disjoint cells separated by the requested webs."""
    templates = {
        "leaf": "M-1 .8Q-.85 -.8 1 -1Q.9 .75 -1 .8Z",
        "bamboo": "M-.65 .95Q-.95 .1 -.6 -.9Q0 -1 .55 -.92Q.9 .2 .7 .9Q0 1 -.65 .95Z",
        "wave": "M-1 -.45Q-.45 -1 0 -.5Q.5 0 1 -.45L1 .45Q.5 1 0 .5Q-.5 0 -1 .45Z",
        "diamond": "M-1 0L0 -1L1 0L0 1Z",
        "branch": "M-.9 .9L-.22 -.12L-.3 -.96L0 -.32L.84 -.92L.22 .04L-.52 .96Z",
    }
    try:
        data = json.loads(content)
        rows, cols, fill = (data[k] for k in ("rows", "columns", "fill"))
        if (
            any(type(n) is not int or not 1 <= n <= 8 for n in (rows, cols))
            or type(fill) is not int
            or not 30 <= fill <= 100
            or type(data["alternate"]) is not bool
        ):
            raise ValueError()
        template = templates[data["opening"]]
        width, height = spec["width_mm"], spec["height_mm"]
        edge, bridge = spec["border_mm"], spec["bridge_mm"]
        dx = (width - 2 * edge + bridge) / cols
        dy = (height - 2 * edge + bridge) / rows
        if min(dx, dy) <= bridge:
            raise ValueError()
        from shapely import affinity
        from shapely.geometry import Polygon, box
        from svgpathtools import parse_path

        outline = parse_path(template)
        vertices = [segment.point(i / 8) for segment in outline for i in range(8)]
        base = Polygon([(v.real, v.imag) for v in vertices])
        cell_width, cell_height = dx - bridge, dy - bridge
        base = affinity.scale(base, cell_width * fill / 200, cell_height * fill / 200, origin=(0, 0))
        cell = box(-cell_width / 2, -cell_height / 2, cell_width / 2, cell_height / 2)
        protected = spec.get("protected_zones", [])
        active_cells = []
        for row in range(rows):
            for col in range(cols):
                cx = edge + (col + 0.5) * dx - bridge / 2
                cy = edge + (row + 0.5) * dy - bridge / 2
                if any(
                    cx + cell_width / 2 > x
                    and cx - cell_width / 2 < x + w
                    and cy + cell_height / 2 > y
                    and cy - cell_height / 2 < y + h
                    for x, y, w, h in protected
                ):
                    continue
                active_cells.append((row, col, cx, cy))
        if not active_cells:
            raise ValueError()
        desired = width * height * (1 - target / 100) / len(active_cells)
        # Adjust a common offset within each cell. Round corners to the SVG tolerance.
        low, high = -max(dx, dy), max(dx, dy)
        for _ in range(18):
            offset = (low + high) / 2
            aperture = base.buffer(offset, quad_segs=4).intersection(cell)
            if aperture.area < desired:
                low = offset
            else:
                high = offset
        aperture = aperture.simplify(spec["tolerance_mm"] / 3, preserve_topology=True)
        if aperture.geom_type != "Polygon" or aperture.is_empty:
            raise ValueError()
        path = [f"M0 0H{width}V{height}H0Z"]
        for row, col, cx, cy in active_cells:
            sign = -1 if data["alternate"] and (row + col) % 2 else 1
            pts = [f"{cx + sign * x:.3f},{cy + y:.3f}" for x, y in list(aperture.exterior.coords)[:-1]]
            path.append("M" + "L".join(pts) + "Z")
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}"><path fill-rule="evenodd" d="{" ".join(path)}"/></svg>'
    except (ValueError, KeyError, TypeError):
        return content


def generate(prompt, spec, workshop, target, tolerance, mode="parametric"):
    if mode not in ("parametric", "svg"):
        raise InputError("Mode de génération inconnu.")
    validate_spec(spec)
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 16000:
        raise InputError("Le brief doit contenir entre 1 et 16 000 caractères.")
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in (target, tolerance)) or not (
        0 < target < 100 and 0 < tolerance <= 25
    ):
        raise InputError("Occultation entre 0 et 100 % et tolérance de 0 à 25 points requises.")
    if workshop is not None:
        from .workshop_profile import validate

        workshop = validate(workshop)
    started = monotonic()
    candidates = []
    failure = None
    for index in range(2):
        messages = [
            {
                "role": "user",
                "content": f"{prompt}\nVariante {index + 1}. Occultation {target} % ± {tolerance} points. Renvoie uniquement le SVG.",
            }
        ]
        previous = math.inf
        for attempt in range(2):
            remaining = 120 - (monotonic() - started)
            if remaining <= 0:
                failure = "Budget de 120 secondes atteint."
                break
            trial_start = monotonic()
            try:
                with _budget(remaining):
                    model, model_output = _complete(messages, remaining, spec, target, mode)
                    raw = _drawing(model_output, spec, target) if mode == "parametric" else model_output
                    if len(raw.encode()) > 32000:
                        raise InputError("Dessin généré au-delà de 32 Ko.", code="ai_response")
            except GenerationDeadline:
                return {"candidates": candidates, "failure": "Budget de 120 secondes atteint."}
            except InputError as exc:
                failure = str(exc)
                if exc.code == "ai_response":
                    break
                return {"candidates": candidates, "failure": failure}
            row = {
                "variant": index + 1,
                "attempt": attempt + 1,
                "model": model,
                "raw": raw,
                "model_output": model_output,
                "seconds": monotonic() - started,
                "check": None,
                "reason": "",
            }
            candidates.append(row)
            try:
                with _budget(120 - (monotonic() - started)):
                    check = check_svg(raw, spec, workshop)
                opacity = 100 - check["metrics"]["open_area_percent"]
                critical = [
                    f
                    for f in check["findings"]
                    if f["severity"] == "error"
                    or f["code"]
                    in (
                        "THIN_METAL",
                        "CLOSE_CUTS",
                        "SMALL_CUTOUT",
                        "CUTOUT_TIP",
                        "EROSION_COLLAPSE",
                        "CUTOUT_NECK",
                        "LONG_BRIDGE",
                        "BORDER_INTERRUPTED",
                        "CLOSE_CUTS_MORE",
                        "EROSION_DISCONNECTION",
                    )
                ]
                score = len(critical) + int(abs(opacity - target) > tolerance)
                issue = "; ".join(f"{f['code']} en {f.get('position_mm')} mm {f['evidence']}" for f in critical[:3])
                row.update(raw=svg_text(raw), check=check, reason=f"Occultation {opacity:.1f} %. {issue}")
            except GenerationDeadline:
                row["reason"] = "Budget dépassé pendant le contrôle."
                return {"candidates": candidates, "failure": row["reason"]}
            except (ValueError, RecursionError, AssertionError) as exc:
                score = 10000
                row["reason"] = str(exc)
            row["seconds"] = monotonic() - trial_start
            if score == 0 or score >= previous:
                break
            previous = score
            retry_prefix = (
                "Ajuste les paramètres JSON (opening, rows, columns, fill, alternate) pour corriger : "
                if mode == "parametric"
                else "Corrige le SVG complet. "
            )
            messages.extend(
                [
                    {"role": "assistant", "content": model_output},
                    {"role": "user", "content": retry_prefix + row["reason"]},
                ]
            )
    return {"candidates": candidates, "failure": failure}


def validate_archive(archive, selected_svg):
    if not isinstance(archive, dict) or set(archive) - {"edited", "prompt"} != {
        "candidates",
        "selected",
        "target",
        "tolerance",
    }:
        raise InputError("Historique IA incompatible.")
    if type(archive.get("edited", False)) is not bool or (
        "prompt" in archive and (not isinstance(archive["prompt"], str) or len(archive["prompt"]) > 16000)
    ):
        raise InputError("Provenance de variante IA incompatible.")
    rows, choice = archive["candidates"], archive["selected"]
    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 4
        or type(choice) is not int
        or not 0 <= choice < len(rows)
        or any(type(archive[k]) not in (int, float) for k in ("target", "tolerance"))
        or not 0 < archive["target"] < 100
        or not 0 < archive["tolerance"] <= 25
    ):
        raise InputError("Sélection de variante IA incompatible.")
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) - {"model_output"} != {"model", "raw", "seconds", "attempt", "variant"}
            or (
                "model_output" in row
                and (not isinstance(row["model_output"], str) or len(row["model_output"].encode()) > 32000)
            )
            or not isinstance(row["model"], str)
            or not 0 < len(row["model"]) <= 120
            or not isinstance(row["raw"], str)
            or len(row["raw"].encode()) > 32000
            or type(row["seconds"]) not in (int, float)
            or not math.isfinite(row["seconds"])
            or row["seconds"] < 0
            or any(type(row[k]) is not int or row[k] not in (1, 2) for k in ("attempt", "variant"))
        ):
            raise InputError("Historique IA illisible.")
    if (rows[choice]["raw"] != selected_svg) != archive.get("edited", False):
        raise InputError("Le dessin diffère de la variante IA choisie.")
